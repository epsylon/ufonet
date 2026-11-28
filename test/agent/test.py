#!/usr/bin/env python3
"""Tests for core.p2p.agent (auto-redeployable payloads).

Plain-script convention: every check appends to `err`, one 'FAIL: ...'
line is printed per error and the exit status is 0 only when clean.
No network: payloads are served by a fake fetcher backed by an
in-memory dict.

Run from the ufonet root:  PYTHONPATH=. python3 test/agent/test.py
"""
import hashlib
import json
import os
import sys
import tempfile

from core.p2p.agent import (
    MANIFEST_NAME,
    PAYLOAD_DIR,
    ManifestEntry,
    build_manifest,
    deploy_plan,
    hash_file,
    load_manifest,
    redeploy,
    sign_manifest,
    verify_manifest,
    verify_local_payloads,
    write_manifest,
)

KEY = "U-NATi0n!"
err = []


def check(cond, msg):
    if not cond:
        err.append(msg)


class FakeResponse(object):
    """Minimal stand-in for a requests.Response (status + .content)."""

    def __init__(self, status_code, content):
        self.status_code = status_code
        self.content = content


def fake_fetcher(served):
    """A fetcher that never touches the network: bytes from `served`."""

    def _inner(url):
        if url in served:
            return (True, FakeResponse(200, served[url]))
        return (False, None)

    return _inner


def bad_fetcher(url):
    """Always fails: the transport is broken, so (False, None)."""
    return (False, None)


# ---------------------------------------------------------------- #
# 1. build_manifest: top-level files only, sizes + sha256 correct
# ---------------------------------------------------------------- #
tmp = tempfile.mkdtemp()
pdir = os.path.join(tmp, "payloads")
os.makedirs(os.path.join(pdir, "sub"))  # must be skipped
files = {"a.py": b"print('a')\n", "b.txt": b"bee\x00bytes" + bytes(range(256))}
for name, content in files.items():
    with open(os.path.join(pdir, name), "wb") as fh:
        fh.write(content)
with open(os.path.join(pdir, "sub", "hidden.py"), "wb") as fh:
    fh.write(b"nested")

manifest = build_manifest(pdir, base_url="http://mirror.local/payloads/")
entries = manifest.get("entries")
check(isinstance(entries, list) and len(entries) == 2, "build_manifest: expected 2 entries, got %r" % (entries,))
check(manifest.get("version") == 1, "build_manifest: version != 1 (%r)" % manifest.get("version"))
check(bool(manifest.get("generated")), "build_manifest: no generated timestamp")
names = [e.get("name") for e in entries]
check(sorted(names) == ["a.py", "b.txt"], "build_manifest: unexpected names %r" % names)
for entry in entries:
    check("sub" not in entry.get("name", ""), "build_manifest: subdirectory leaked: %r" % entry)
    ref = hashlib.sha256(files[entry["name"]]).hexdigest()
    check(entry.get("sha256") == ref, "build_manifest: sha256 mismatch for %s" % entry.get("name"))
    check(entry.get("size") == len(files[entry["name"]]), "build_manifest: size mismatch for %s" % entry.get("name"))
    check(entry.get("url") == "http://mirror.local/payloads/" + entry["name"], "build_manifest: bad url %r" % entry.get("url"))

# empty dir -> entries []
empty_manifest = build_manifest(os.path.join(tmp, "empty"))
check(empty_manifest.get("entries") == [], "build_manifest: empty dir != [] (%r)" % empty_manifest.get("entries"))
# missing dir -> entries [], no raise
check(build_manifest(os.path.join(tmp, "does-not-exist")).get("entries") == [],
      "build_manifest: missing dir raised or returned entries")

# hash_file reference + unreadable path
check(hash_file(os.path.join(pdir, "a.py")) == hashlib.sha256(files["a.py"]).hexdigest(),
      "hash_file: digest != hashlib reference")
check(hash_file(os.path.join(pdir, "nope")) == "", "hash_file: missing file != ''")

# ---------------------------------------------------------------- #
# 2. sign / verify roundtrip, tampering, wrong key, no exceptions
# ---------------------------------------------------------------- #
sig = sign_manifest(manifest, KEY)
check(isinstance(sig, str) and len(sig) == 40, "sign_manifest: not a 40-char hex HMAC-SHA1 (%r)" % sig)
check(sig == sign_manifest(manifest, KEY), "sign_manifest: not deterministic")
check(verify_manifest(manifest, KEY, sig), "verify_manifest: roundtrip failed")

tampered = json.loads(json.dumps(manifest))
tampered["entries"][0]["sha256"] = "0" * 64
check(not verify_manifest(tampered, KEY, sig), "verify_manifest: tampered entry accepted")
tampered_url = json.loads(json.dumps(manifest))
tampered_url["entries"][0]["url"] = "http://evil.local/a.py"
check(not verify_manifest(tampered_url, KEY, sig), "verify_manifest: tampered url accepted")
check(not verify_manifest(manifest, "wrong key", sig), "verify_manifest: wrong key accepted")
check(not verify_manifest(manifest, KEY, "0" * 40), "verify_manifest: forged signature accepted")
# malformed input must not raise
try:
    bad = verify_manifest("not a dict", KEY, sig)
    check(bad is False, "verify_manifest: non-dict manifest not refused")
except Exception as exc:
    err.append("verify_manifest: raised on non-dict manifest: %s" % exc)
try:
    check(verify_manifest(manifest, KEY, "") is False, "verify_manifest: missing signature not refused")
    check(verify_manifest({}, KEY, sig) is False, "verify_manifest: empty manifest not refused")
except Exception as exc:
    err.append("verify_manifest: raised on missing signature: %s" % exc)

# ---------------------------------------------------------------- #
# 3. write_manifest / load_manifest roundtrip + corrupt file
# ---------------------------------------------------------------- #
dest = os.path.join(tmp, "publish")
path = write_manifest(manifest, KEY, dest)
check(path == os.path.join(dest, MANIFEST_NAME), "write_manifest: unexpected path %r" % path)
check(os.path.isfile(path), "write_manifest: file missing")
loaded_manifest, loaded_sig = load_manifest(path)
check(loaded_manifest == manifest, "load_manifest: manifest differs after roundtrip")
check(loaded_sig == sig, "load_manifest: signature differs after roundtrip")
check(verify_manifest(loaded_manifest, KEY, loaded_sig), "load_manifest: loaded signature fails verify")

corrupt = os.path.join(tmp, "corrupt.json")
with open(corrupt, "w") as fh:
    fh.write("{ this is not json")
check(load_manifest(corrupt) == ({}, ""), "load_manifest: corrupt JSON not refused")
check(load_manifest(os.path.join(tmp, "nope.json")) == ({}, ""), "load_manifest: missing file not refused")
with open(corrupt, "w") as fh:
    json.dump({"manifest": "not a dict"}, fh)
check(load_manifest(corrupt) == ({}, ""), "load_manifest: wrong shape not refused")

# ---------------------------------------------------------------- #
# 4. deploy_plan: only missing / mismatching entries
# ---------------------------------------------------------------- #
local = os.path.join(tmp, "local")
os.makedirs(local)
with open(os.path.join(local, "ok.txt"), "wb") as fh:
    fh.write(b"good bytes")
with open(os.path.join(local, "stale.txt"), "wb") as fh:
    fh.write(b"different content")
plan_manifest = {
    "version": 1,
    "generated": "2026-11-29T00:00:00+00:00",
    "entries": [
        {"name": "ok.txt", "size": 10, "sha256": hashlib.sha256(b"good bytes").hexdigest(), "url": "u-ok"},
        {"name": "missing.txt", "size": 4, "sha256": hashlib.sha256(b"MISS").hexdigest(), "url": "u-missing"},
        {"name": "stale.txt", "size": 17, "sha256": hashlib.sha256(b"stale content").hexdigest(), "url": "u-stale"},
    ],
}
plan_names = [entry.name for entry in deploy_plan(local, plan_manifest)]
check(plan_names == ["missing.txt", "stale.txt"], "deploy_plan: %r" % plan_names)
check(all(isinstance(entry, ManifestEntry) for entry in deploy_plan(local, plan_manifest)),
      "deploy_plan: entries are not ManifestEntry")

local_hashes, missing = verify_local_payloads(local, plan_manifest)
check(set(local_hashes) == {"ok.txt", "stale.txt"}, "verify_local_payloads: local_hashes %r" % sorted(local_hashes))
check(local_hashes.get("ok.txt") == hashlib.sha256(b"good bytes").hexdigest(),
      "verify_local_payloads: wrong local hash")
check(set(missing) == {"missing.txt"}, "verify_local_payloads: missing %r" % sorted(missing))
# nothing to do -> empty plan
check(deploy_plan(local, {"entries": [{"name": "ok.txt", "size": 10,
                                       "sha256": local_hashes["ok.txt"], "url": "u"}]}) == [],
      "deploy_plan: matching file should not be re-fetched")
check(deploy_plan(local, {"entries": "junk"}) == [], "deploy_plan: junk entries not ignored")

# ---------------------------------------------------------------- #
# 5. redeploy: happy path, bad signature, unverified bytes
# ---------------------------------------------------------------- #
# happy path: the signature is computed over the manifest body and then
# injected into it, exactly as write_manifest()/load_manifest() pair up.
serve = {"http://mirror.local/payloads/" + name: content for name, content in files.items()}
redeploy_dir = os.path.join(tmp, "redeploy")
os.makedirs(redeploy_dir)
redeploy_manifest = build_manifest(pdir, base_url="http://mirror.local/payloads/")
redeploy_manifest["signature"] = sign_manifest(redeploy_manifest, KEY)
out = redeploy(redeploy_dir, redeploy_manifest, KEY, fetcher=fake_fetcher(serve))
check(out.get("ok") is True, "redeploy: ok != True (%r)" % out)
check(out.get("verified") == 2 and out.get("fetched") == 2, "redeploy: counts %r" % out)
check(out.get("failed") == [], "redeploy: unexpected failures %r" % out.get("failed"))
for name, content in files.items():
    written = os.path.join(redeploy_dir, name)
    check(os.path.isfile(written), "redeploy: %s not written" % name)
    if os.path.isfile(written):
        with open(written, "rb") as fh:
            check(fh.read() == content, "redeploy: %s content differs" % name)
check(not [f for f in os.listdir(redeploy_dir) if f.endswith(".tmp")],
      "redeploy: temporary files left behind")

# bad signature: nothing is fetched, nothing is written
guard_dir = os.path.join(tmp, "guard")
os.makedirs(guard_dir)
tampered_body = json.loads(json.dumps(redeploy_manifest))
tampered_body["entries"][0]["sha256"] = "de" * 32  # poisoned entry
tampered_body["signature"] = tampered_body["signature"][:-1] + ("0" if tampered_body["signature"][-1] != "0" else "1")
out = redeploy(guard_dir, tampered_body, KEY, fetcher=fake_fetcher(serve))
check(out.get("ok") is False, "redeploy: bad signature ok != False (%r)" % out)
check(out.get("reason") == "bad signature", "redeploy: reason %r" % out.get("reason"))
check(out.get("fetched") == 0 and out.get("verified") == 0, "redeploy: counted work on bad signature (%r)" % out)
check(os.listdir(guard_dir) == [], "redeploy: wrote files despite a bad signature (%r)" % os.listdir(guard_dir))

# unverified bytes: hash mismatch -> not written, listed as failed
poison_dir = os.path.join(tmp, "poison")
os.makedirs(poison_dir)
poison_manifest = {
    "version": 1,
    "generated": "2026-11-29T00:00:00+00:00",
    "entries": [
        {"name": "bad.py", "size": 9, "sha256": hashlib.sha256(b"expected").hexdigest(), "url": "u-bad"},
    ],
}
poison_manifest["signature"] = sign_manifest(poison_manifest, KEY)
out = redeploy(poison_dir, poison_manifest, KEY, fetcher=fake_fetcher({"u-bad": b"EVIL!!!!"}))
check(out.get("ok") is True, "redeploy: unverified payload ok != True (%r)" % out)
check(out.get("failed") == ["bad.py"], "redeploy: bad payload not in failed %r" % out.get("failed"))
check(out.get("verified") == 0, "redeploy: counted an unverified payload (%r)" % out)
check(os.listdir(poison_dir) == [], "redeploy: wrote unverified bytes (%r)" % os.listdir(poison_dir))
check(not os.path.exists(os.path.join(poison_dir, "bad.py.tmp")), "redeploy: left a tmp file for bad bytes")

# unreachable manifest (fetcher always fails / bad path)
out = redeploy(poison_dir, poison_manifest, KEY, fetcher=bad_fetcher)
check(out.get("ok") is True and out.get("failed") == ["bad.py"] and out.get("fetched") == 0,
      "redeploy: transport failure not handled (%r)" % out)

# unsigned manifest -> refused, no writes
unsigned = json.loads(json.dumps(poison_manifest))
unsigned.pop("signature")
out = redeploy(guard_dir, unsigned, KEY, fetcher=fake_fetcher(serve))
check(out.get("ok") is False and os.listdir(guard_dir) == [],
      "redeploy: unsigned manifest not refused (%r)" % out)

# no entry needs anything -> still ok, nothing fetched
fresh = os.path.join(tmp, "fresh")
os.makedirs(fresh)
out = redeploy(fresh, {"version": 1, "entries": [], "signature": sign_manifest({"version": 1, "entries": []}, KEY)},
               KEY, fetcher=fake_fetcher(serve))
check(out == {"ok": True, "reason": "", "fetched": 0, "verified": 0, "failed": []},
      "redeploy: empty manifest result %r" % out)

check(PAYLOAD_DIR == "payloads/", "PAYLOAD_DIR != 'payloads/'")

for msg in err:
    print("FAIL: %s" % msg)
print("agent: %s (%d checks failed)" % ("OK" if not err else "FAILED", len(err)))
sys.exit(0 if not err else 1)