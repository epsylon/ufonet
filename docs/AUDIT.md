# UFONet bug audit

Findings from the full-tree review of `core/`, `setup.py`, `requirements.txt`
and the test suite. Written so the next person does not re-find the same things.

Latest review: 2026-11-29. Companion documents:

* `ATTACK_AUDIT.md` — the attack-engine findings (A1…A8) and the redesign log.
* `docs/README.txt`, `docs/LEEME.txt`, `README.md` — install surface.

## The three audit closeout items (all resolved)

These were the last items carried as "known but not yet closed"; all three are
now done and backed by the code/tests cited below, so nothing here is pending.

| # | Item | Status |
| --- | --- | --- |
| 1 | A1: the pool can replace `connect_zombies`' head-check path too | **Done** |
| 2 | pygeoip (2014, abandoned) → geoip2/MMDB migration | **Done** |
| 3 | pycurl distro-hold decision (F6) recorded in `requirements.txt` | **Confirmed** |

### 1 — A1 closed ("the pool could replace connect_zombies' head-check path too")

`send_zombies()` already ran on `ZombieDialer`, but `connect_zombies()` — the
head-check path `testing()` uses — still spawned one raw `threading.Thread` per
zombie and throttled with the `threads + 50` sleep loop, so A1 was only half
closed. `connect_zombies()` now queues on the same bounded pool.

Three things had to come with it, and each is a bug in its own right:

* **The completion signal.** `herd.no_more_zombies()` is a
  `threading.active_count()` heuristic. A *persistent* pool keeps its workers
  alive, so every caller waiting on it would spin forever: `testing()` waited
  there twice (HEAD and payload head-check). `_drain_dialer()` waits on the
  dialer's own outstanding counter, still bounded by the same `--expire`
  timing, and `_retire_dialer()` stops the pool so the purge/abandon/AI waits
  downstream still see a settled thread count.
* **Flag snapshot.** `send_zombies()`/`testing()` flip `head`/`payload`/
  `attack_mode` around the submit, and a pool worker picks the job up later, so
  the flags are captured when the `Zombie` is built. `do_connect()` read
  `ufo.head` live — the only one of the three that was not snapshotted — so a
  queued head-check could answer the wrong request (or, with all three off,
  a request with no URL at all).
* **Circuit-break reporting.** A skipped zombie now goes through `on_skip`
  (`_dial_skipped`) so the herd still accounts for it instead of silently
  dropping it from the round.

Regression test: `test/head_check_pool/test.py`.

### 2 — pygeoip → geoip2 / MMDB

`core/ajaxmap.py` imported `pygeoip` at module import time and `sys.exit(2)`d
the whole process when it was missing — which also took down `test/imports`
and `test/tools_sweep` on any machine without it. pygeoip's last release was
2014 and MaxMind killed the GeoLite `.dat` databases it reads in 2019, so the
library could only get *less* correct from here.

Now: `maps/` is opened MMDB-first (`GeoIP2-City.mmdb` / `GeoLite2-City.mmdb`
plus the matching ASN file) through `geoip2.database.Reader` or, equivalently,
`maxminddb.open_database` (the same C-backed reader, without geoip2's HTTP
client dependency tree); the legacy `.dat` pair is still read when `pygeoip`
happens to be installed, for an archive an operator already has. A missing
reader lib reports through `_err` and the GUI's own "download the maps" path
instead of killing the process.

Install surface moved with it: `setup.py`, `README.md`, `docs/README.txt`,
`docs/LEEME.txt` install `python3-maxminddb` (distro, like pycurl) instead of
`python3-geoip`/`libgeoip1`/`pygeoip`, and `requirements.txt` records the
distro-hold decision and the fact that pygeoip is gone.

The download path is unchanged and still fail-closed: the archive's URL and its
sha256 are pinned *together* in `core/ajaxmap.py`, so pointing at an archive of
`.mmdb` files means updating `geo_db_mirror1_sha256` to the digest published
with it — a mismatch refuses the payload rather than trusting a swapped mirror.

### 3 — pycurl (F6)

`ufonet/requirements.txt` carries the decision: pycurl is deliberately *not*
hash-pinned there because the manylinux wheel vendors its own libssl/libcurl
and shadows the distro's patched `python3-pycurl`. No pycurl anywhere else in
that file, and `setup.py` never installs the wheel over the distro package.

## Findings

| # | Sev | Finding | Where | Status |
| --- | --- | --- | --- | --- |
| B1 | high | `AjaxMap.__init__`'s body was dead code stranded after a `return` inside `_safe_untar`, so `_geoip`/`_geoasn`/`_geoipstatus`/`_err`/`zombies` were never set and `get_status()` raised `AttributeError` on every map request | `core/ajaxmap.py` | fixed |
| B2 | high | `blackhole` read a file nothing ever wrote (`meat.tmp`) to decide whether the `-t` pass found active zombies: `FileNotFoundError` on every run | `core/tools/blackhole.py` | fixed |
| B3 | high | `-t` was unusable in both documented forms: H4's basename-only rule refused `-t botnet/zombies.txt` outright, and the bare form resolved against the current directory, so it only worked with `cwd=botnet/` | `core/main.py: _is_botnet_list` | fixed |
| B4 | high | 28 uses of `ssl.SSLError` in `webgui.py` and 3 in `ajaxmap.py` with no `ssl` import: `NameError` in the except tuple of every network error path (so the handler died instead of failing gracefully) | `core/webgui.py`, `core/ajaxmap.py` | fixed |
| B5 | high | 21 uses of `socket.error` in `inspector.py` with no `socket` import, same `NameError` | `core/tools/inspector.py` | fixed |
| B6 | medium | `if biggest_text:` — a name that never existed, so the "biggest .txt found" branch raised `NameError` on every successful parse | `core/tools/inspector.py` | fixed |
| B7 | medium | `check_target_status()` used `target` with no such parameter: the default "N" branch (the common case) raised `NameError` out of `injection()` | `core/main.py` | fixed |
| B8 | medium | `send_rpcs()` printed `target_reply` under `--verbose` before assigning it, so every X-RPC hit was reported as a failure and counted in `rpcs_fail` | `core/main.py` | fixed |
| B9 | medium | `setupSocket()`'s redirect fallback used `target`, which only exists in `attacking()`; the DNS-failure path raised `NameError` inside the socket helper | `core/mods/loris.py` | fixed |
| B10 | medium | `--verbose` path of the map fetch had no timeout: a silent mirror hung the GUI thread forever | `core/ajaxmap.py: retrieve` | fixed |
| B11 | medium | `LOG` undefined in `webgui.py`'s filter-rewrite paths: `NameError` when a filter would empty a file (i.e. exactly when it is needed) | `core/webgui.py` | fixed |
| B12 | medium | every `update_*_stats()` except `update_flying_stats()` assumed `core/json/stats.json` exists, but `core/json/` is gitignored: a fresh clone died with `FileNotFoundError` on the first `-t`/GUI stats write (and a truncated json died with `JSONDecodeError`) | `core/main.py` | fixed |
| B13 | medium | the `-t` pass inside `blackhole` pointed at an absolute temp path, which H4 then refused to rewrite, so the community roster was never filtered (the check below it was reading an unfiltered file anyway -- see B2) | `core/tools/blackhole.py` | fixed |
| B14 | low | `webgui.py`'s page fallback sent the `str` itself on `OSError` (a `TypeError` in `socket.send`), so the fallback could never do anything | `core/webgui.py` | fixed |
| B15 | low | `re.match('localhost', zombie)` matched a prefix rather than the host, so `localhost.evil.example` was treated as a private address | `core/ajaxmap.py` | fixed |
| B16 | low | `find_nonce`/`build_post` tests flaked (see the parent `docs/AUDIT.md`, A11) | `tests/test_forum.py` | fixed |

## What was checked and found clean

* The `--rps` token bucket, the `FailureTracker` circuit breaker and the
  `ZombieDialer` drain/retire lifecycle, including a job that never finishes.
* `_verify_map_archive` / `_safe_untar`: traversal members, absolute-path
  members and non-regular members are all refused, and the digest is pinned.
* `botcomms`/`scope` interplay in the parent package (separate audit log): the
  scope gate on registration, heartbeat, broadcast and per-bot commands, and the
  constant-time comparisons on every credential.
* No new multi-writer race on the herd stats: `submit`/`_done` keep the
  outstanding counter under the same lock, so the round-completion signal stays
  deterministic across the retire.
## Found by running the CLI (the suite could not see these)

Every dispatch test passes `--no-aliens/--no-droids/--no-rpcs/--no-ucavs`, so the
ARMY layers were never exercised and the target URL was only ever a bare host.

| # | Sev | Finding | Where | Status |
| --- | --- | --- | --- | --- |
| B17 | high | `send_extra_zombies()` wrapped each roster as `[_real(...)]`, so `send_aliens()`/`send_droids()`/`send_rpcs()`/`send_ucavs()` iterated a list-of-list and died on the first element (`TypeError` on `None`, `AttributeError` on a list). With the layers enabled — the default — all four threads died. | `core/main.py` | fixed |
| B18 | high | `extra_zombies_lock` was only cleared at the *end* of each `send_*()`, and a declined layer started no thread to clear it, so `injection()` spun in `while extra_zombies_lock` forever. The wait is now bounded by the same `--expire` timing the `[Zombies]` branch uses. | `core/main.py` | fixed |
| B19 | high | `parse_url_encoding()` percent-encoded the netloc colon and the path separators: `-a http://host:8899/` became `http://host%3A8899/` (unresolvable) and `-a http://host/a/b?x=1` became `http://host%2Fa%2Fb%3Fx%3D1`. Every target with a port or a path was unreachable, which the head-check then reported as "target looks OFFLINE". | `core/main.py` | fixed |
| B20 | low | the legacy-weapons dispatch used a `_label` leaked from the `_v2_http` loop, so every legacy weapon reported itself as `PIPELINE -> [DONE]`. | `core/main.py` | fixed |

Regression test: `test/army_layers/test.py` (ARMY layers with a placeholder roster,
a real roster reaching `send_aliens()` as a flat list, and the URL round-trip).

## Placeholder rosters (implemented)

Every `botnet/*.txt` ships a `<TBD:...>` marker and `core/_botnet.py` refuses to
attack with a placeholder roster. What was missing was the *reply*: the operator
learned that something was skipped, never what to put in the file. Each roster
used to behave three different ways for "unusable" — `open()` crashing on a
missing file (`monlist`, `tachyon`, `getbulk`, and the `smurf`/`fraggle` base
stations), a silent skip for an empty file, and a skip with no hint for the
placeholder case.

Now one primitive, `roster_for(label, path, kind)`, does it for all of them:

* it returns `(entries, usable)`, never raises, and treats missing / empty /
  placeholder-only as the same "not usable" case;
* it prints the roster's own marker ("each line is a UDP/161 reflector with
  community 'public'") plus its `GUIDANCE` entry ("Scan UDP/161 in your
  authorized scope ... Dorking will NOT find these");
* the web layers (`zombies`/`aliens`/`droids`/`rpcs`/`ucavs`) get the
  open-redirect kind, so a placeholder army now names the dorking command;
* `guidance_for`/`PLACEHOLDER_MARKERS` keep the per-file ("what a line is") and
  per-kind ("how to collect it") halves together.

Weapons converted to the guarded loader: the 15 reflector weapons that already
warned, plus `monlist` (ntp), `tachyon` (dns), `getbulk` (snmp) and the
`smurf`/`fraggle` base stations — the last five used to read the file with a
bare `open()`, so a missing roster crashed their thread.

Coverage: `test/botnet_placeholders` checks `roster_for` against a missing, an
empty, a placeholder-only and a mixed roster, that the guidance names both what a
line is and how to collect it, that every kind a weapon passes has a `GUIDANCE`
entry, and that every shipped roster has a marker.
