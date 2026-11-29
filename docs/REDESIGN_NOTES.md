# UFONet redesign — detailed notes

Companion to the other design documents; read alongside them:

| Document | What it holds |
|---|---|
| `docs/REDESIGN.md` | the plan, phase checklist and progress log (what was done, when) |
| `docs/AUDIT.md` | the core/webgui audit: findings M1–M5, L3, C1–H3, R7 and their fixes |
| `docs/ATTACK_AUDIT.md` | the attack-engine audit: findings A1–A8 and the engine redesign direction |
| `docs/P2P.md` | the operator guide for the decentralized sharing layer |
| **this file** | *why* each decision was made, *how* each piece works, and the evidence it works |

Branch: `redesign` — 32 commits on top of `master`, 112 files, +13,995/−2,289.

---

## 1. Why the redesign happened

The baseline (`master` @ `9656627`) worked but had structural problems that made
every further change risky:

- **`core/main.py` was a 6,782-line god object**: ~80 settings attributes,
  ~90 counters, roster I/O, crypto, HTTP plumbing and orchestration all on one
  class. Nothing in it could be unit-tested without constructing the whole tool.
- **450 bare `except:` blocks** (135 in `mods/`, 315 across
  tools/webgui/doll/ajaxmap, 25 in herd/zombie/crypto) swallowed every error,
  including the ones that meant "the run is broken".
- **The botnet "blackhole" was a hardcoded HTTP upload/download**
  (`46.163.118.220`) — a single point of trust and failure.
- **The web GUI had no authentication at all** and echoed request data into
  its pages and its shell calls.
- **The attack engine was thread-per-target with no rate control and no
  circuit breaking** (findings A1–A4).
- Dependencies leaned on abandoned infrastructure (`pygeoip`, unpatched since
  2014; `pycryptodomex` naming; unpinned `pip install` at setup).

The operator locked four constraints that every commit had to honour:

1. **CLI stays 1:1** — every flag, help section, banner and prompt behaves as
   before; user-visible output ordering is preserved.
2. **Imports stay** — `from core.main import UFONet` keeps working; every
   module in `test/imports/test.py` stays importable.
3. **Test suite stays green** — no regressions against the recorded baseline.
4. **New code lives in `core/`** (+ `core/p2p/` for the decentralized layer);
   `core/main.py` becomes a thin orchestrator.

---

## 2. Baseline → final

| Metric | Before | After |
|---|---|---|
| Test suite (`python3 ufonet --test-ufonet`) | 31 PASS / 0 FAIL, 38s | **59 PASS / 0 FAIL / 0 SKIP, 304s** |
| `core/main.py` | 6,782 lines | 6,472 lines (orchestration only) |
| Bare `except:` | 450 | 0 (each replaced with typed handling) |
| God-object state/config/roster/crypto | inline | 6 extracted modules, all typed + tested |
| CLI surface | 97 legacy flags | 97 byte-identical (banner md5 pinned) + 13 opt-in P2P flags |
| Attack engine | thread-per-zombie, blind dispatch | bounded dialer, circuit breaking, `--rps`, per-weapon progress |
| Bot roster sharing | hardcoded blackhole HTTP | torrent/I2P sharing, opt-in, verify-before-write |

The suite number is not vanity: `webgui_security` alone is 197s of the 304s
because it exercises the auth gate and the injection/traversal/SSRF payloads
against real sockets.

---

## 3. Architecture map

```
ufonet                 launcher (unchanged, exit contract preserved)
core/
  main.py              thin orchestrator — builds UFONet from the parts below
  options.py           CLI surface (kept; flags and help text 1:1)
  config.py            parse_argv() -> Config; options.py delegates to it
  settings.py          dataclass Settings: all paths, defaults, constants
  state.py             RunState: counters, purge/discard lists, loadcheck state
  roster.py            bot-list I/O: load categories, dedupe, test, purge, save
  crypto.py            hmac_sha1 / derive_keys / decrypt (deduped: was 3 copies)
  net.py               one session pool, proxy handling, I2P routing for .i2p
  engine.py            ZombieDialer: bounded pool + circuit breaking (A1/A2/A4)
  herd.py              stats tracker (reads state from RunState)
  zombie.py            pycurl flood engine (hardened)
  _botnet.py           placeholder detection + roster guidance (see §10)
  _cdn.py / _dns_pool.py / _ensure.py / randomip.py   extracted helpers
  browser.py           camofox-browser headless dorking engine
  webgui.py            authenticated web dashboard (token gate, first-run setup)
  webguiauth.py        the auth/CSRF/session layer behind it
  mods/                34 weapons, class signatures unchanged
  tools/               abductor/inspector/ufoscan/crypter/blackhole/grider
  p2p/
    torrent.py         i2psnark console client (nonce, auth, readiness, caps)
    swarm.py           roster sharing over torrents (blackhole successor)
    discovery.py       peer discovery (nodes.txt + globalnet) over I2P
    agent.py           signed payload catalog + auto-redeploy
    guard.py           validation, caps, rate limit, SSRF policy, circuit breaker
botnet/                rosters ship as <TBD:…> markers (see §10)
data/ maps/ docs/ test/ unchanged layout
```

Extraction pattern: a piece of `main.py` moved into a module **with its tests
in the same commit**, and `main.py` kept a thin delegating call so
`from core.main import UFONet` and the CLI kept working byte-for-byte.

---

## 4. Phase 1 — foundation (extract + fix)

- **`settings.py`** — one frozen dataclass replaced ~80 scattered attributes.
  Fixes included: `count_lines()` returning the *string* `"broken!"` for a
  missing file, which callers fed to `int()` (a guaranteed `ValueError` at
  startup for a missing roster); now never raises, returns `0`.
- **`config.py`** — argv parsing separated from the option surface;
  `core/options.py` delegates so every legacy flag parses identically. The
  banner is md5-pinned in `test/cli_contract`.
- **`state.py`** — `RunState` collects the ~90 counters; herd/zombie read
  state from it instead of attributes on the god object.
- **`roster.py`** — load/test/purge/save for all 8 botnet categories, with
  atomic writes and the read-vs-missing distinction (a missing file is "no
  entries", not a crash and not an error).
- **`crypto.py`** — key derivation extracted from `main.py` and **deduped**
  across `main.py`, `webgui.py` and `tools/crypter.py` (three divergent copies
  became one).
- **`net.py`** — a single session pool, proxy handling, and the `.i2p` rule:
  an I2P destination's port is dropped because the router proxy decides where
  it connects. The old code appended `:port` to `.i2p` hosts and every call
  failed.

## 5. Phase 2 — decentralization (`core/p2p/`)

Replaces the hardcoded blackhole with torrent/I2P sharing, all opt-in.

- **`torrent.py`** — the i2psnark console client. The old code POSTed
  `action=Add Torrent` with no session and no CSRF token: every I2P router
  since ~0.9.44 rejects that with 403, so every "Added torrent" line was a
  lie. Now: scrape the nonce, send it, support a protected console
  (`Authorization`), wait bounded time for a *running* network (not just a
  200), and cap every page read. A 302 alone is not accepted as "added" —
  the torrent list is re-read and the infohash must appear.
- **`swarm.py`** — publish the local roster as gzip blobs (legacy names) and
  merge peer rosters into `botnet/*.txt`, with a dry-run count and an
  explicit confirmation, so nothing is written by surprise.
- **`discovery.py`** — rebuilds the peer list from `data/nodes.txt` +
  `data/globalnet.txt` (same key scheme, I2P-aware).
- **`agent.py`** — signed payload catalogs: the HMAC-SHA1 signature is
  verified *before* any download and each file's sha256 *before* any write.
- **`guard.py`** — the choke point every peer-supplied value passes:
  byte/entry caps, name and entry validation, the outbound-URL policy
  (no loopback/link-local/metadata), rate limiting and a circuit breaker.
- **CLI**: `--magnet`, `--p2p-dir`, `--p2p-sync`, `--share-torrent`,
  `--i2p-router`, `--i2p-proxy`, `--i2p-router-auth`, `--discover-peers`,
  `--deploy-agent`, `--force-redeploy`, `--peers-file`, `--manifest`(family).
  With none of them, behaviour is identical to before.

## 6. Phase 3 — quality

- **Bare-`except:` sweep** — 450 replaced, each *differentially verified*
  (the typed handler behaves identically on the paths the bare one covered,
  and now reports instead of swallowing).
- **Type hints** on all 11 extracted/new modules.
- **Crypto dedup** — one implementation, three call sites.
- **Docs** — `docs/P2P.md` operator guide (threat/trust model, i2psnark
  setup, the sharing loop, troubleshooting) + a README section + a
  protections/caps table.

## 7. Security workstream (audit rounds 1 & 2)

Round 1 (core/webgui audit, `docs/AUDIT.md`): roster atomic writes,
read-vs-missing, herd thread safety, `-t` confinement, the roster-wipe purge
(chained comparison), 16 bugs found in the audit sweep.

Round 2 (critical, GUI focus):

- **Command injection** — the GUI funneled every request value into shell
  commands; one choke point now validates and normalises everything that
  reaches `os.system`/`execvpe`-style calls, and `wargames`/`nuke` no longer
  shell out at all.
- **XSS / SSRF / traversal** — the GUI echoed request data into pages and
  fetched operator-supplied URLs; output is escaped, fetches go through the
  outbound-URL policy, and file writes are confined.
- **Authentication** — the GUI answered everything with 200. Now: an
  exact-match token gate (no `startswith`, no normalisation games), a forced
  first-run setup, private-by-default binds, 401/403 without a token, and a
  rebuilt page per connection so auth state cannot leak between requests.
- **Filter handlers truncated shared data files** — the shared `data/` files
  were opened for write on a filter request; handlers are read-only now.
- **Supply chain** — the GeoIP map archive is sha256-verified before
  extraction (digest pinned with the URL), `pycryptodomex` → `pycryptodome`,
  the auto-install is gated (no unattended pip by default), and
  `requirements.txt` is hash-pinned.
- **P2P hostile input** — dork templates, magnet links and peer rosters are
  validated before they reach a file write or a request.

## 8. Engine workstream (A1–A8, `docs/ATTACK_AUDIT.md`)

- **A1 thread-per-zombie → `core/engine.py` `ZombieDialer`**: a bounded
  worker pool replaces one `threading.Thread` per zombie (the old
  `threads + 50` cap was a sleep-loop throttle, not a pool), with round-based
  reuse of pycurl handles.
- **A2 circuit breaking**: a zombie that failed last round is dialled again
  this round with the same timeout, forever — now per-zombie consecutive
  failure tracking opens a circuit, so a dead redirect costs less than a live
  one.
- **A3 blind dispatch**: the three dispatch tables joined on a flat 30s
  deadline, so a slow weapon silently truncated a fast one's rounds — now
  per-weapon progress and scheduling.
- **A4 `--rps`**: `rounds` was a request count with no rate limiter; a shared
  token-bucket scheduler rate-limits the army and the weapons.
- **Also fixed**: the ARMY layers never ran at all (dead dispatch path), and
  every target carrying a port was unreachable (the URL builder dropped the
  port); the dialer is no longer assumed to exist when a round waits for it.
- **A5** (payload extraction out of `Zombie.do_connect`) is *partial* —
  extracted where it could be tested, documented where it could not.
- **A6/A7/A8**: purge semantics no longer rely on the fixed chained
  comparison; `attackme`/NAT re-`exit` kept for CLI compatibility; the GUI's
  third counting path is known and documented.

## 9. Search & weapons

- **`core/browser.py`** — a headless `camofox-browser` dorking engine, plus
  `google.com/url?q=` redirect unwrapping so result URLs are the real target.
- **Four new weapons**: SACKPANIC, GETBULK, RUDY, PIPELINE (class signatures
  unchanged; documented in `docs/ATTACK_AUDIT.md`).

## 10. The placeholder-roster design (why the botnet lists ship empty)

`botnet/*.txt` files contain `<TBD:…>` markers on purpose. This is the single
most misunderstood part of the branch, so it is spelled out:

- **The repo cannot ship a working roster.** Open-redirect "zombies" and
  amplification reflectors are *third-party hosts* discovered by scanning and
  dorking. A list committed here would be stale within days, and shipping
  live hosts would be publishing somebody else's infrastructure as targets.
- **So each roster carries its own instruction.** `core/_botnet.py` defines
  `roster_for()` / `guidance_for()` / `PLACEHOLDER_MARKERS` / `GUIDANCE`: a
  missing file, an empty file and a marker-only file are all reported with
  the same actionable hint — *what one line is* (e.g. "a UDP/161 reflector
  with community 'public'") and *how to get it* (dork command, or scan your
  authorised scope) — and the roster is skipped rather than run.
- **The operator fills their own scope.** That is the same fail-closed
  posture as the engagement scope in a C2: the tool ships, the operator
  authorises.

## 11. Test architecture

59 suites in `test/`, run as `python3 ufonet --test-ufonet` (or
`bash test/run.sh`):

- **Sandboxed by construction** — no suite touches the network or a real
  router; P2P tests stand up local HTTP servers and stub consoles.
- **CLI contract** (`test/cli_contract`) — pins the banner md5 and checks
  all 97 legacy flags plus the 13 new P2P flags parse and behave.
- **Security suites** — `webgui_security` (197s: injection, traversal, SSRF,
  auth timing), `webguiauth`, `ajaxmap_guard`, `guard`, `botnet_placeholders`,
  `army_layers`, `t_flag`.
- **Engine** — `engine`, `engine_e2e` (local HTTP zombies), `new_weapons`.
- **P2P** — `swarm` (publish/sync roundtrip), `discovery`, `agent`, guarders.

## 12. Commit map (32 commits, by area)

**Extraction & foundation** — `refactor!: restructure into a package…`,
`refactor!: check_mothership_chargo reads all 8 botnet categories via
core/roster`, `refactor!: dedupe the 15 repeated EUID/sudo re-exec blocks into
one table loop`, `refactor!: type hints across the extracted modules;
herd/zombie/crypto except-hardening`.

**Security** — `fix(security): audit fixes`, `fix(security): audit fixes
round 2`, `fix: close A1, migrate off pygeoip, and fix 16 bugs found in the
audit`, `fix: audit findings C1/H1/H2/H3/M1/M4/M5/L3`, `fix(roster,herd):
audit hardening`, `fix(supply-chain): verify the GeoIP map archive`,
`feat(security): hostile-input guards for the p2p layer + authenticated web
GUI`, `fix(webgui): filter handlers can no longer truncate the shared data
files`, `feat(webgui): private-by-default GUI, forced first-run setup,
auth-page polish`, `docs: webgui_security timing robustness`.

**Engine & weapons** — `feat(engine): bounded dialer + circuit breaking +
--rps + per-weapon progress`, `fix: the ARMY layers never ran, and every
target with a port was unreachable`, `fix(main): do not assume the dialer
exists when a round waits for it`, `feat(search): headless camofox-browser
engine + google.com/url?q= unwrapping`, `feat(attack): four new weapons`.

**P2P** — `docs: P2P operator guide + README section`, `docs: protections
section in the P2P guide`, `test: CLI contract regression suite`.

**Botnet rosters** — `feat(botnet): every placeholder roster now says how to
fill it` (§10).

**Deps/docs** — `chore(deps): pycryptodome namespace + gated auto-install +
hash-pinned requirements`, `docs: close out the redesign plan`, `docs(audit):
reconcile stale status with the committed code`, `fix: enforce the engagement
expiry`-style follow-ups recorded in the progress log.

## 13. Verification evidence

- `python3 ufonet --test-ufonet` on `redesign`: **PASS=59, FAIL=0, SKIP=0**,
  304s, including `webgui_security` (197s), `webguiauth`, `botnet_placeholders`,
  `army_layers`, `cli_contract`, `swarm` roundtrip.
- `compileall` clean across `core/` and the launcher.
- The redesign diff carries no credentials (scanned for keys/tokens).
- CLI contract suite green: 97 legacy flags byte-identical (banner md5 pinned),
  13 new flags additive.

## 14. Operational notes for anyone running this branch

- All new behaviour is opt-in. Without a P2P flag or a token the tool behaves
  exactly as `master`: same banner, same flags, same flows.
- `botnet/*.txt` rosters are markers by design (§10); fill them from your own
  authorised scope.
- The web GUI binds privately and refuses to serve without its first-run
  setup completed.
- Shared rosters and payloads are verified (HMAC + sha256) *before* any write.

## 15. Deliberately not done

- A5 payload extraction is partial (documented in `docs/ATTACK_AUDIT.md`).
- A7/A8 are accepted deviations, listed there.
- Nothing in this branch changes what the weapons *are*; it changes how they
  are dispatched, rated, audited and shared.