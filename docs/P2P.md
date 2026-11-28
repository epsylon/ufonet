# Decentralized sharing: I2P + magnet torrents

This is the operator guide for UFONet's decentralized bot-sharing layer: the
successor of the old "blackhole". Read it before you point UFONet at a swarm.

The short version: rosters are shared as gzip blobs carried by **magnet
torrents over I2P**, driven by your *own* router's console (i2psnark). There
is no server to point at, no roster host to seize, and no HTTP upload that
identifies the seeder.

Everything described here is **opt-in**. With none of these flags on the
command line, UFONet behaves exactly as before.

| | |
|---|---|
| Source of truth for the code | `core/p2p/torrent.py`, `core/p2p/swarm.py`, `core/p2p/discovery.py`, `core/p2p/agent.py`, `core/net.py`, `core/main.py` (`_run_p2p_pass`) |
| Design notes | `docs/REDESIGN.md` (phase 2) |
| Legacy behaviour it complements | `docs/README_blackhole.txt` |

---

## 1. Threat & trust model

Read this section twice. The p2p layer moves *data written by strangers* into
your attack roster, so the trust boundaries matter more than the features.

**Peer files are hostile input.**

* A downloaded roster can contain anything a botnet list can: dead hosts,
  hosts that log every request, hosts that answer you with something else
  entirely, honeypots, or addresses that point your zombies somewhere you did
  not intend. UFONet will dial what you merge. Nothing in the swarm can
  authenticate a roster: there is no signature, no allowlist, no reputation.
* Merging is done from the *top level* of `--p2p-dir` only, and only files
  whose names map onto a known category are read. Unknown names, empty or
  comment-only files and truncated `.gz` files are skipped silently (that is
  the normal case: a folder full of peer debris), never fatal.
* A magnet link is data too. An attacker-supplied magnet can point i2psnark
  at whatever the swarm serves. Treat a magnet file like an executable from
  the same source as the rest of the input.
* `data/nodes.txt`, `data/globalnet.txt` and your `--peers-file` are input as
  well: entries are normalised (a malformed port such as `host:0`, `host:abc`,
  a userinfo prefix `user@host` and a non-HTTP scheme are rejected) and an
  `.i2p` entry loses any port it carried, but the *addresses* themselves are
  only as trustworthy as whoever handed you the file.

**Signed payload manifests are the one verified path.**

* `--deploy-agent` verifies an HMAC-SHA1 signature over the manifest's
  canonical JSON **before any download happens**; a bad or tampered manifest
  aborts the whole pass ("refusing to deploy anything").
* Every payload's sha256 is recomputed **before any write**; bytes that do not
  verify are dropped, never written, and never replace a working local file.
* Installs are atomic (`.tmp` + rename), so a killed run cannot leave a
  half-written payload behind.

**What publishing costs you.**

* `--share-torrent` publishes *your* roster to everyone who gets the magnet.
  I2P hides the addresses of the peers; it does not make the roster private.
  Do not publish lists you do not want public, and do not publish lists that
  identify your infrastructure.
* Your I2P router's console (`http://127.0.0.1:7657`) and its HTTP proxy
  (`http://127.0.0.1:4444`) are local services. Keep the console bound to
  localhost, protect it with a password if anything else can reach that port,
  and remember that the proxy is a proxy: anything on the box can use it.

**What this layer does not do.**

* It does not anonymise your attacks: zombies are still dialled over clearnet
  exactly as before. Only the *sharing* moves into I2P.
* It does not verify that a shared roster is "good". Run
  `-t 'botnet/zombies.txt'` (or `--test-offline`) after a merge, before an
  attack.

---

## 2. Quickstart: get an I2P router running

You need a working I2P router with the **i2psnark** plugin enabled. UFONet
only *talks* to it over HTTP; it never embeds a router.

1. Install Java (a JRE is enough), then run the I2P installer:

        java -jar i2pinstall.jar

   or use your distribution's package. Then start the router:

        ./i2prouter start       # or: i2prouter start

2. Wait for the router console at **http://127.0.0.1:7657** to show a
   *running network*. First-time integration takes a few minutes; the console
   says "starting", "integrating" or "testing network" until then. A console
   that answers at all is not a router that will carry tunnels.

3. Enable i2psnark: router console -> *Configure* -> *Clients* (or
   `http://127.0.0.1:7657/configclients`), tick **i2psnark**, start it. It
   appears at **http://127.0.0.1:7657/i2psnark/**.

4. **Point i2psnark's download directory at the folder you will pass to
   `--p2p-dir`** (default: `shared_bots/`, relative to the UFONet root). This
   is the one setting operators miss: UFONet reads the folder, i2psnark
   writes it, so both must agree.

5. Optional, recommended if the console port is not localhost-only: set a
   console password (router console -> *Configure* -> *UI* or
   `http://127.0.0.1:7657/configui`) and pass it later with
   `--i2p-router-auth`.

Quick check that UFONet sees the router:

        python3 ufonet --magnet magnets.txt

If the console is unreachable or still integrating, UFONet says so and skips
the magnets (see [Troubleshooting](#8-troubleshooting)) instead of guessing.

---

## 3. The sharing loop

Five moves, in order. Steps 1-3 are the publisher, 4-5 the consumer; most
operators do both.

```
   ┌─ this node ─────────────┐        ┌─ peer ─────────────────┐
   │ 1) --share-torrent      │        │ 1) --share-torrent     │
   │    community_*.txt.gz   │ magnet │    community_*.txt.gz  │
   │ 2) seed folder          ├───────►│ 2) seed folder         │
   │    in i2psnark          │  link  │                        │
   └─────────────────────────┘        └────────────────────────┘
                    ▲                          │
                    │  4) i2psnark downloads   │
                    └──────────────────────────┘
   5) --p2p-sync: shared_bots/  ->  botnet/*.txt   (count, confirm, merge)
```

### 3.1 Publish — `--share-torrent`

Writes one blob per roster category into the p2p folder, using the legacy
blackhole names on purpose so old consumers keep working:

| category | local file | published blob (paths shown for the default folder) |
|---|---|---|
| zombies | `botnet/zombies.txt` | `shared_bots/community_zombies.txt.gz` |
| aliens | `botnet/aliens.txt` | `shared_bots/community_aliens.txt.gz` |
| droids | `botnet/droids.txt` | `shared_bots/community_droids.txt.gz` |
| ucavs | `botnet/ucavs.txt` | `shared_bots/community_ucavs.txt.gz` |
| rpcs | `botnet/rpcs.txt` | `shared_bots/community_rpcs.txt.gz` |
| dnss | `botnet/dns.txt` | `shared_bots/community_dnss.txt.gz` |
| ntps | `botnet/ntp.txt` | `shared_bots/community_ntps.txt.gz` |
| snmps | `botnet/snmp.txt` | `shared_bots/community_snmps.txt.gz` |

        python3 ufonet --share-torrent --p2p-dir shared_bots/

        [Info] [AI] [P2P] Published 3 roster snapshot(s) into: 'shared_bots/'
        [Info] [AI] [P2P] Seed that folder in i2psnark and share the magnet link(s) with your peers

The payload is a plain gzip text file, one address per line. Blank lines,
`#`/`;` comments and duplicates are dropped, so re-publishing is safe. A
category with no usable entries is not published (and says so at `-v`).

### 3.2 Seed

i2psnark can create a torrent from a folder on disk ("Create torrent" from
your data directory), which hands you the magnet link. Keep the seeding
torrent pointed at the same `--p2p-dir`, so what you publish and what you
share stay the same folder. Publish the link wherever your peers will find
it — that channel is deliberately outside UFONet.

### 3.3 Magnet — `--magnet FILE`

`--magnet` is **repeatable**. The file holds one magnet link per line; blank
lines and `#` comments are skipped, duplicates dropped:

        # peers.txt
        magnet:?xt=urn:btih:AAA...
        magnet:?xt=urn:btih:BBB...

        python3 ufonet --magnet magnets.txt

For every link UFONet scrapes the i2psnark form for a **fresh CSRF nonce**
(a stale nonce is a silent 403 that looks like success), POSTs the magnet
with your console credentials, and *retries once* on 403. Links already
handed to the router in this run are skipped, so re-running is a no-op.
Routers with CSRF disabled accept the empty nonce.

### 3.4 Download

Nothing to do in UFONet: i2psnark fetches the swarm's data into the directory
configured in step 2.2. Watch the i2psnark UI, not UFONet, for progress.
Peer torrents may unpack into a sub-folder — remember that `--p2p-sync` reads
the **top level** of `--p2p-dir` only, so a peer's folder is expected to drop
its roster files at the top level.

### 3.5 Sync — `--p2p-sync`

Scans the folder and merges what it finds into the local `botnet/` lists. It
counts first, asks second, writes last:

        python3 ufonet --p2p-sync --p2p-dir shared_bots/

        [Info] [AI] [P2P] Found 4 shared roster(s) with 37 new entry(ies)
        [AI] Merge them into the local botnet lists? (Y/n)
           - zombies: 12 new
           - aliens: 25 new

* The dry-run pass writes **nothing at all** — not even a touch — so a stray
  call can never rewrite your army.
* `--force-yes` answers the prompt for you (unattended runs).
* Only "new" entries are appended; existing entries keep their position, the
  merge order the old blackhole AI used.
* Anything empty, unknown, truncated or comment-only is skipped, never fatal.
* The pass runs *after* the attack flow (like the legacy `--download-nodes`
  did), so a freshly merged roster is used by the next run.

---

## 4. Flags

All of them live in the `*Decentralized (p2p)*` section of `--help`. None of
them changes the meaning of any legacy flag.

| flag | default | what it does |
|---|---|---|
| `--magnet FILE` | — | Add magnet links from FILE (one per line, `#` comments) to the local i2psnark. **Repeatable.** Requires a reachable, ready router console. |
| `--p2p-dir DIR` | `shared_bots/` | Folder where shared rosters land: what i2psnark downloads into, what `--share-torrent` writes, what `--p2p-sync` reads. Point i2psnark's data dir here. |
| `--p2p-sync` | off | Scan `--p2p-dir` and merge downloaded rosters into `botnet/*.txt`: dry-run counts + confirm (or `--force-yes`). |
| `--share-torrent` | off | Publish the local rosters as `community_<category>.txt.gz` blobs into `--p2p-dir`, ready to seed. |
| `--i2p-router URL` | `http://127.0.0.1:7657` | Router console base URL (readiness probes, nonce scrape, magnet POST). |
| `--i2p-proxy URL` | `http://127.0.0.1:4444` | Router HTTP proxy used to dial `.i2p` hosts. Ignored for clearnet peers. |
| `--i2p-router-auth S` | — | Credential for a protected console. A value starting with `Basic ` is used as-is, otherwise `Basic ` is prefixed. |
| `--discover-peers` | off | Discover community peers from `data/nodes.txt` + `data/globalnet.txt` (globalnet decrypted with the same key scheme as before) and save them, I2P-aware. |
| `--peers-file FILE` | `data/peers.txt` | Where discovered peers are written (one address per line). Re-reads as a peer list on the next pass. |
| `--deploy-agent [DIR]` | `payloads/` | Run the signed-payload auto-redeploy pass for DIR. Signature verified before any download, sha256 before any write. |
| `--manifest FILE` | `<DIR>/payload-manifest.json` | Signed manifest to redeploy from. |
| `--manifest-key KEY` | UFONet's built-in crypto key | Shared passphrase for the manifest HMAC-SHA1 signature. |
| `--force-redeploy` | off | Re-fetch every manifest entry instead of only what is missing or changed locally. |

`--i2p-router`, `--i2p-proxy` and `--i2p-router-auth` also apply to peer
discovery's dial-outs, not just to the magnet step.

---

## 5. Peers — `--discover-peers`

Legacy UFONet kept its community "nodes" in two flat files. Both are still
the sources, now typed and I2P-aware:

* `data/nodes.txt` — plain `IP[:PORT]` entries.
* `data/globalnet.txt` — `owner#$#comment#$#warp#$#enc_ip` streams whose
  address slot is decrypted exactly as before; a slot that does not decrypt
  is dropped rather than guessed at.

        python3 ufonet --discover-peers --peers-file data/peers.txt

        [Info] [AI] [P2P] Discovered 42 peer(s) (clearnet + .i2p) -> saved to: 'data/peers.txt'

`nodes.txt` wins ties, first-seen order is kept, and the file round-trips:
save it, read it back, save it again — same list.

---

## 6. Signed payloads — `--deploy-agent`

The third piece: a peer publishes a *signed manifest* of a payload directory
plus the payload files themselves (torrent magnets and/or HTTP mirrors), and
any node can re-deploy that set without knowing a central host.

        # publisher side
        python3 -c "from core.p2p.agent import build_manifest, write_manifest; \
        print(write_manifest(build_manifest('payloads/'), 'shared-passphrase', 'payloads/'))"
        # consumer side
        python3 ufonet --deploy-agent payloads/ --manifest payloads/payload-manifest.json \
                       --manifest-key shared-passphrase

        [Info] [AI] [P2P] Agent redeploy: 3 payload(s) verified and installed into: 'payloads/'

Order of operations, always: **signature -> plan -> fetch -> hash -> write**.
A manifest that fails verification stops the pass with nothing downloaded; a
single payload whose sha256 does not match is skipped and reported, and a
local file is never replaced by bytes that do not verify.

---

## 7. `.i2p` notes

* An `.i2p` destination is dialled by the **router's HTTP proxy**
  (`--i2p-proxy`, default `http://127.0.0.1:4444`), never directly.
* **An `.i2p` address's port is dropped**: `gateway.i2p:8080` normalises to
  `gateway.i2p`, because the router proxy, not UFONet, decides where the
  destination connects. A port on an `.i2p` name would otherwise cause a
  clearnet dial outside the router proxy.
* I2P routing **wins** over an explicit `--proxy`: a target inside `.i2p`
  must leave through the router proxy, full stop.
* Strict port validation everywhere: `host:0`, `host:abc`, `host:99999`,
  `user@host`, `ftp://host` and empty entries are rejected rather than
  "best-effort" parsed.
* `--i2p-router` only needs to answer HTTP; `.i2p` browsing/tunnels only need
  the proxy port. Keep them on localhost.

---

## 8. Troubleshooting

| symptom | meaning | fix |
|---|---|---|
| `I2P router console not reachable at 'http://127.0.0.1:7657'` | Router not started, or console on another host/port | Start the router (`./i2prouter start`), or point `--i2p-router URL` at the real console. |
| `I2P router still integrating` | Console answers, network not running yet | Wait for integration (minutes on a fresh install); magnets are added on the next pass. Bounded wait is ~5s by design. |
| `Magnets from 'x': 0 added / N total` | Links already added this run, or router refused them | Normal on re-run (dedup). Otherwise check the i2psnark log; confirm the nonce scrape works (console password = `--i2p-router-auth`). |
| i2psnark 403 on magnet add | Stale/missing CSRF nonce, or a password-protected console | Retried once automatically. If it persists: set `--i2p-router-auth`; do not rotate the console password mid-run. |
| `No shared rosters found ... [nothing to merge!]` | Nothing recognised at the top level of `--p2p-dir` | Check i2psnark's download dir == `--p2p-dir`; check the torrent finished; remember only top-level, known-named files are read. |
| Roster file is 0 bytes / `.gz` fails to open | Interrupted download (i2psnark placeholder) | Let the swarm finish; truncated files are skipped, not fatal. |
| `Local lists are already up to date` | Merge found nothing new | Expected after a repeat sync. |
| `No readable manifest at ...` | Wrong path | Default is `<DIR>/payload-manifest.json`; override with `--manifest`. |
| `Manifest signature check FAILED` | Wrong key, or a tampered manifest | Wrong `--manifest-key` is the usual cause. Nothing is deployed — that is the protection working. |
| Publishing writes nothing for a category | Category empty, unusable, or folder unwritable | Fill `botnet/<category>.txt` first; check permissions on `--p2p-dir`. |

Verbose mode (`-v`) logs what was skipped and why.

---

## 9. Legacy vs p2p

The old flow is not removed; it is *complemented*. Same blob names, same
files, no hardcoded host, no HTTP upload.

| legacy | now | note |
|---|---|---|
| `--blackhole` (gzip blob HTTP upload from `/var/www/ufonet`) | `--share-torrent` | Same `community_<category>.txt.gz` names, new transport: a folder you seed in i2psnark. No writable web root required. |
| hardcoded blackhole IP `46.163.118.220` / GitHub raw download | any peer's magnet, `--magnet FILE` | No single point of failure or trust; nothing to seize. |
| `--up-to <IP>` | peer's magnet link | You do not push to an IP; peers pull your torrent. |
| `--down-from <IP>` | `--magnet FILE` + `--p2p-sync` | Downloads land in `--p2p-dir`, then merge after a count + confirm. |
| `--download-nodes` (Radar) | `--discover-peers` (with `--peers-file`) | Same sources (`nodes.txt` + `globalnet.txt`, same decryption), now I2P-aware and saved to a file you can re-read. |
| magic folder `/tmp/blackhole` | `--p2p-dir` (default `shared_bots/`) | One folder, three roles: i2psnark's download dir, what you publish, what you sync. |
| "AI" thread swallowing failures in bare `except:` blocks | one `[Info]`/`[Error]` line per step + dry-run preview | A blackholed blackhole no longer looks like a quiet one. |
| (nothing) | `--deploy-agent` + `--manifest` + `--manifest-key` | New: signed payload auto-redeploy. Signature before download, sha256 before write. |

Rules of thumb when moving over:

* Keep your legacy flags if you already run a blackhole server; the two paths
  can coexist, and blob names are identical.
* If you only *consume*, you need none of the publishing steps: one
  `--magnet` file, one `--p2p-sync`.
* If you only *publish*, you need a router and i2psnark, and a magnet link
  you hand out yourself.

---------

## Protections (peer files are hostile input)

Everything a peer hands you -- rosters in `--p2p-dir`, magnet files, peer
lists, payload manifests -- is bounded in one place, `core/p2p/guard.py`
(ported from the sibling i2cncit design). A peer cannot crash you, exhaust
your memory, write outside your folders, or aim your node at itself:

| Attack | Protection | Operator-visible |
|---|---|---|
| gzip bomb (`community_*.txt.gz` expanding past 8 MB) | decompression refused | `Refusing <file>: blob exceeds N bytes` |
| roster flood (millions of lines) | `MAX_ENTRIES_PER_CATEGORY` (50 000) | `N entries over the cap were not merged` |
| file name escaping `--p2p-dir` | bare file names only | `Skipping unsafe shared name` |
| NUL/control chars, megabyte-long entries | `valid_entry` (length-bounded, printable) | debug line per skipped line |
| manifest pointing at `http://127.0.0.1:7657` (your router console), `file:///`, or a cloud metadata IP | `url_is_allowed`: http(s), no userinfo, no loopback/private/link-local/metadata | `Refusing to fetch payload from ...: <reason>` |
| manifest entry named `../evil` | payload names must be bare file names | `Ignoring manifest entry with unsafe name` |
| oversized payload | `MAX_PAYLOAD_BYTES` (64 MB) | `Payload from ... exceeds N bytes` |
| looping sync passes | `RateLimiter` (30 passes/minute, capped table) | `Sharing pass rate-limited` |
| a peer that keeps failing | `CircuitBreaker` (skipped after 3) | skipped silently, logged |
| a magnet file larger than 1 MB | refused | `Magnet file ... exceeds N bytes` |

### Web GUI token

The web GUI can run commands from a request, so `--gui-token TOKEN` (or
`$UFONET_GUI_TOKEN`) makes it require the token on every request --
`Authorization: Bearer <token>` or `?token=<token>` -- refused *before* any
page renders (HTTP 403). Connections are also rate-limited per address
(60/minute, HTTP 429). Without a token the GUI starts exactly as before, but
prints a warning: anyone who can reach the port can drive attacks.

---------

UFONet is released under the GPLv3. See `../LICENSE`.