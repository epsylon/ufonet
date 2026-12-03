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

   - HTTPFLOOD:
     https://owasp.org/www-community/attacks/HTTP_Flood

   - SLOWHEADERS:
     https://owasp.org/www-community/attacks/Slowloris

   - SLOWBODY:
     https://www.imperva.com/learn/ddos/rudy-r-u-dead-yet/

   - HTTP2BURST:
     https://nvd.nist.gov/vuln/detail/CVE-2023-44487

   - TELNETIAC:
     https://www.iana.org/assignments/telnet-options/telnet-options.xhtml

   - UDPFLOOD:
     https://en.wikipedia.org/wiki/UDP_flood_attack

   - TCPCONNECT:
     https://en.wikipedia.org/wiki/TCP_flood_attack

#### Native HTTP attack modules

  The duration-bounded HTTP modules are implemented directly in UFONet and do
  not require or launch an external security framework:

     python3 ufonet -m 'https://target.example/path' --http-flood 60
     python3 ufonet -m 'https://target.example/path' --slow-headers 120
     python3 ufonet -m 'https://target.example/path' --slow-body 120
     python3 ufonet -m 'https://target.example/path' --http2-burst 60

  Use `--http-workers N` to set the per-module worker limit. TLS certificates
  and hostnames are verified by default; `--insecure-tls` is an explicit
  lab-only opt-out. Private, loopback, link-local, and cloud-metadata targets
  are rejected unless `--allow-private` is supplied. Use these modules only
  against systems you are explicitly authorized to test.

  Tuning options:

     --http-method {GET,POST}    request method used by --http-flood
     --http-no-keepalive         close the connection after every request
     --http-no-random-params     disable cache-busting query parameters
     --http-timeout SECONDS      connect/request timeout (default: 10)
     --slow-headers-interval SEC seconds between partial headers (default: 15)
     --slow-body-length BYTES    declared slow-POST Content-Length (default: 100000)
     --slow-body-interval SEC    seconds between slow-POST body bytes (default: 1)
     --http2-burst-size N        HTTP/2 streams per rapid-reset burst (default: 50)
     --http2-burst-delay MS      milliseconds between rapid-reset bursts (default: 0)

  The duration values (`--http-flood`, `--slow-headers`, `--slow-body`,
  `--http2-burst`) are expressed in seconds and are bounded to 1-3600. The
  legacy count-based flags (`--loris`, `--rudy`, `--rapidreset`, ...) keep
  their original names and semantics.

#### Native network attack modules

  The duration-bounded network modules are also implemented directly in
  UFONet. They use ordinary sockets only, so they need no root privileges,
  no raw sockets, and no external security framework:

    python3 ufonet -m 'target.example:23' --telnet-iac 60
    python3 ufonet -m 'target.example:53' --udp-flood 60
    python3 ufonet -m 'target.example:80' --tcp-connect 60

  * `TELNETIAC` drives the Telnet option-negotiation state machine with
    WILL/DO cycling, unterminated SB sub-negotiations and NOP interleaving.
  * `UDPFLOOD` sends high-rate datagrams from ordinary UDP sockets.
  * `TCPCONNECT` opens TCP connections faster than the target can retire
    them and holds each one open with an incomplete request, exhausting the
    target's connection slots.

  The same safety envelope as the HTTP modules applies: durations are bounded
  to 1-3600 seconds, worker counts are bounded and clamped to the descriptor
  budget, and private, loopback, link-local and cloud-metadata targets are
  rejected unless `--allow-private` is supplied. Use these modules only
  against systems you are explicitly authorized to test.

  Tuning options:

    --net-workers N             native network attack workers (1-512, default: 32)
    --net-timeout SECONDS       connect timeout (default: 10)
    --udp-payload-size BYTES    UDP flood payload size (default: 512)
    --telnet-iac-mode MODE      storm | sb | nop | combined (default: combined)
    --telnet-port PORT          Telnet IAC flood target port (default: 23)
    --tcp-connect-hold SECONDS  seconds each exhausted connection is held (default: 30)
    --tcp-connect-conns N       connections held per exhaustion worker (1-64, default: 4)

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

  If any lib is missing at runtime, UFONet 2.1 will try to auto-install it using pip.

  To run the test suite at any time:

       python3 ufonet --test-ufonet

----------

####  License:

  UFONet is released under the GPLv3. You can find the full license text
in the [LICENSE](./docs/LICENSE) file.

----------

####  Screenshots (current version!):

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-1.png "UFONet CLI banner - botnet, dorks, tools")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-2.png "UFONet CLI banner - 40 weapons & X-Energy")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-3.png "UFONet War Room - EXPLORE (inspect / xray / harvest)")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-4.png "UFONet War Room - BOTNET tactical map")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-5.png "UFONet War Room - ATTACK arsenal")

