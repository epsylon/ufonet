# Attack engine audit & redesign notes

Scope: the "zombie" (open-redirect) army path and the extra-weapons dispatch,
audited against the baseline (`9656627`) and the redesign (`redesign`), plus
the new weapons in `core/mods/`. This is the design document for the
"better-designed stress testing" workstream.

## What the engine does today (post-redesign)

```
./ufonet -a target --loic 50 --memcached 50
  -> parse options (core/config.py)
  -> EUID table -> sudo re-exec for raw-socket weapons
  -> zombie army (botnet/zombies.txt, open redirects): thread-per-zombie,
     semaphore-bounded (threads+50 in flight), pycurl per request
  -> extra weapons: one thread per weapon (raw-socket / HTTP split tables)
  -> herd stats -> purge -> /tmp-free private HTML report (RunState)
```

## Findings

| # | Sev | Finding | Where | Status |
|---|-----|---------|-------|--------|
| A1 | high | **thread-per-zombie**: every zombie spawns a raw `threading.Thread`; the cap (`threads + 50`) is a *sleep-loop* throttle, not a pool. At 5k zombies that is 5k thread creations, GIL thrash, and a pycurl handle per request. | `core/main.py: connect_zombies` | fixed |
| A2 | high | **no per-zombie circuit breaking**: a zombie that failed last round is dialled again this round with the same timeout, every round. One dead redirect costs the same as a live one forever. | `core/zombie.py` / `connect_zombies` | fixed |
| A3 | medium | **weapons are dispatched blind**: the three dispatch tables (`_v2_raw`, `_v2_http`, `_legacy_extras`) join with a flat 30s deadline, so a slow weapon silently truncates a fast one's rounds; there is no per-weapon progress reporting. | `core/main.py: run()` | fixed |
| A4 | medium | **`rounds` is a request count, not a rate**: the engine has no RPS scheduler (only `--delay` between threads), so "101 rounds" bursts and then idles. A rate-limited `--rps` would be the natural control for stress testing. | everywhere | fixed |
| A5 | medium | **zombie payload building is inline** in `Zombie.do_connect` (URL concat + cache busters), duplicated per call; it cannot be unit-tested without a live pycurl. | `core/zombie.py` | partial |
| A6 | low | **purge/expire semantics** relied on the chained-comparison bug (fixed in 9c70771); `--expire` is still advisory. | `remove_discarded_zombies` | fixed |
| A7 | low | **`attackme`/NAT** re-`sys.exit`s mid-flow (kept for compat). | `run()` | accepted |
| A8 | info | **stats** live in RunState + Herd; the GUI has its own third counting (known, documented). | — | accepted |

## Redesign direction (ordered)

1. **A2 first (biggest win per line changed)**: a `core/engine.py` `ZombieDialer`
   with a bounded worker pool + per-zombie consecutive-failure circuit
   breaking + round-based reuse of pycurl handles. `connect_zombies` becomes a
   thin caller. Keeps the CLI identical.
2. **A4**: an optional `--rps N` scheduler for both the army and the weapons
   (token bucket, shared).
3. **A3**: per-weapon threads report progress; the 30s join becomes
   "join the longest-running weapon + report", not a truncation.
4. **A5**: extract `build_payload_url()` so the URL concat is testable.
5. **A1**: replace thread-per-zombie with the pool from (1) + a reuse counter
   in the herd stats.

### A1 (done)

`ZombieDialer` from (1) now backs *every* dispatcher, `connect_zombies()` (the
head-check path in `testing()`) included -- it was the last caller that still
spawned one raw `threading.Thread` per zombie and throttled with the
`threads + 50` sleep loop. Three details had to come with it:

- **the completion signal**: `herd.no_more_zombies()` is a
  `threading.active_count()` heuristic, and a *persistent* pool keeps its
  workers alive, so those waits would never fire again (`testing()` used to
  hang there). `_drain_dialer()` waits on the dialer's own outstanding counter
  under the same `--expire` timing, and `_retire_dialer()` stops the pool so
  the purge/abandon/AI waits downstream still see a settled thread count.
- **flag snapshot**: `send_zombies()` flips `head`/`payload`/`attack_mode`
  around the submit, and a worker picks the job up later, so the flags are
  snapshotted when the `Zombie` is built (`Zombie.head` was the only one still
  read live inside `do_connect()`).
- **circuit-break reporting**: a skipped zombie goes through `on_skip`
  (`_dial_skipped`) so the herd still accounts for it.

Regression coverage: `test/head_check_pool/test.py`.

### A2–A5 (status)

The "Redesign direction" list above is now mostly landed (`core/engine.py`,
commit `b4f1352`), verified against `test/engine/test.py` +
`test/head_check_pool/test.py`:

- **A2 — fixed**: `FailureTracker` (consecutive-failure circuit breaker) backs
  the `ZombieDialer`; a broken zombie is reported through `on_skip`
  (`_dial_skipped`) instead of being re-dialled.
- **A3 — fixed**: `_weapon_thread()` makes each weapon announce its own
  completion, so a slow weapon no longer truncates a fast one's reporting.
- **A4 — fixed**: `--rps N` (`core/config.py`) drives a shared `TokenBucket`
  that paces the army.
- **A5 — partial**: `build_payload_url()` is extracted and unit-tested in
  `core/engine.py`, but the live `Zombie.do_connect()` path still builds the
  payload inline and does not call it yet; finishing A5 means migrating
  `do_connect()` onto the helper.

## New weapons (this branch)

| weapon | vector | notes |
|--------|--------|-------|
| `SACKPANIC` | TCP selective-ack panic (CVE-2019-11477/11478/11479) | small MSS + malformed/overlapping SACK blocks: the classic kernel-overflow-stack attack, pure scapy |
| `GETBULK` | SNMP GetBulk amplification | bigger responders than Get: same UDP/161 reflectors, more bytes per query |
| `RUDY` | slow HTTP POST body (R.U.D.Y.) | declares a large `Content-Length`, trickles one byte per interval: exhausts the connection table, not the bandwidth |
| `PIPELINE` | HTTP request pipelining flood | many requests on one keep-alive socket without waiting for replies: per-connection request amplification |

All four follow the existing module contract (`class X: attacking(target,
rounds)`), use the existing botnet reflector files where relevant, and ship
unit tests.