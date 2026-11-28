#!/usr/bin/env python3
"""core.roster: bot-list read/merge/write helpers (extract_*/send_*/update_* backing)."""
import os, sys, tempfile

err = []

from core.roster import (
    read_entries, is_placeholder, load_category, load_all,
    merge_entries, write_entries, merge_category_file,
)
from core._botnet import is_placeholder as _is_placeholder
from core.settings import Settings

BOTNET_FILES = Settings().BOTNET_FILES

# --- 1) read_entries: blanks, comments, dupes, CRLF-ish whitespace, missing file
tmpdir = tempfile.mkdtemp()
path = os.path.join(tmpdir, "list.txt")
with open(path, "w", newline="") as f:
    f.write("\n")                       # blank line
    f.write("# a comment\n")             # comment
    f.write("  8.8.8.8  \r\n")          # CRLF + surrounding spaces
    f.write("\n")
    f.write("8.8.8.8\n")                 # duplicate (after strip)
    f.write("1.1.1.1\n")
    f.write("   # indented comment\n")  # whitespace-prefixed comment
    f.write("https://example.com/x?y=1&z=2\r\n")  # CRLF, url chars
    f.write("\n")
got = read_entries(path)
expected = ["8.8.8.8", "1.1.1.1", "https://example.com/x?y=1&z=2"]
if got != expected:
    err.append(f"read_entries: got {got!r}, expected {expected!r}")
if read_entries(os.path.join(tmpdir, "nope-does-not-exist.txt")) != []:
    err.append("read_entries: missing file must return []")

# --- 2) is_placeholder parity vs core._botnet (the single source of truth)
# table built from _botnet.py's rule: TEST-NET-1/2/3 IPs, '<TBD:...>' wrappers
# and blank strings are placeholders; real hosts/urls are not.
TABLE = [
    ("203.0.113.5", True),                 # TEST-NET-3
    ("192.0.2.1", True),                   # TEST-NET-1
    ("198.51.100.99", True),               # TEST-NET-2
    ("203.0.113.0", True),                 # network address itself
    ("192.0.2.255", True),                 # top of TEST-NET-1
    ("8.8.8.8", False),                    # real public IP
    ("1.1.1.1", False),                    # real public IP
    ("10.0.0.1", False),                   # private, not documentation range
    ("https://example.com/", False),       # real host
    ("example.com:8080", False),           # real host with port
    ("https://203.0.113.1/path", True),    # placeholder IP behind a URL
    ("http://192.0.2.5:80/x", True),       # placeholder IP behind a URL
    ("203.0.113.1:11211", True),           # placeholder IP with port
    ("198.51.100.0/24", True),             # CIDR text: host part is in TEST-NET-2
    ("<TBD:dork-page.php?url=>", True),    # dork template (botnet/zombies.txt)
    ("", True),                            # blank string
    ("   ", True),                         # whitespace-only strips to blank
    ("<tbd:lower-case>", False),           # wrapper is case-sensitive
    ("203.0.113.999", False),              # not a valid IP
    ("2001:db8::1", False),                 # real-ish IPv6, not in demo nets
]
parity_ok = 0
for entry, expected_ph in TABLE:
    got_roster = is_placeholder(entry)
    got_botnet = _is_placeholder(entry)
    if got_roster is not got_botnet:
        err.append(f"is_placeholder({entry!r}): roster={got_roster} != _botnet={got_botnet}")
    elif got_roster != expected_ph:
        err.append(f"is_placeholder({entry!r}) = {got_roster}, expected {expected_ph}")
    else:
        parity_ok += 1

# re-export check: same object, not a copy
if is_placeholder is not _is_placeholder:
    err.append("roster.is_placeholder must re-export core._botnet.is_placeholder")

# load_category with/without placeholder filtering
cat_path = os.path.join(tmpdir, "mixed.txt")
with open(cat_path, "w") as f:
    f.write("<TBD:dork-x?u=>\n8.8.8.8\n203.0.113.9\n\n# note\n8.8.8.8\n")
if load_category(cat_path) != ["<TBD:dork-x?u=>", "8.8.8.8", "203.0.113.9"]:
    err.append(f"load_category(raw): {load_category(cat_path)!r}")
if load_category(cat_path, drop_placeholders=True) != ["8.8.8.8"]:
    err.append(f"load_category(drop_placeholders): {load_category(cat_path, drop_placeholders=True)!r}")
if load_category(os.path.join(tmpdir, "nope2.txt")) != []:
    err.append("load_category: missing file must return []")

# --- 3) merge_entries order/dedupe + merge_category_file dry-run vs write
merged = merge_entries(["a", "b", "a", ""], ["b", "c", "# note", "  ", "c"])
if merged != ["a", "b", "c"]:
    err.append(f"merge_entries: got {merged!r}, expected ['a', 'b', 'c']")
if merge_entries([], []) != []:
    err.append("merge_entries: empty inputs must return []")

m_path = os.path.join(tmpdir, "merge.txt")
with open(m_path, "w") as f:
    f.write("8.8.8.8\n1.1.1.1\n")
before_bytes = open(m_path, "rb").read()
num_new, new_entries = merge_category_file(m_path, ["9.9.9.9", "8.8.8.8", "9.9.9.9"])
if num_new != 1 or new_entries != ["9.9.9.9"]:
    err.append(f"merge_category_file(dry_run=True): got ({num_new}, {new_entries!r}), expected (1, ['9.9.9.9'])")
if open(m_path, "rb").read() != before_bytes:
    err.append("merge_category_file(dry_run=True) must NOT modify the file")
num_new2, new_entries2 = merge_category_file(m_path, ["9.9.9.9", "2.2.2.2"], dry_run=False)
# the earlier dry_run never wrote, so both 9.9.9.9 and 2.2.2.2 are new here
if num_new2 != 2 or new_entries2 != ["9.9.9.9", "2.2.2.2"]:
    err.append(f"merge_category_file(dry_run=False): got ({num_new2}, {new_entries2!r})")
if read_entries(m_path) != ["8.8.8.8", "1.1.1.1", "9.9.9.9", "2.2.2.2"]:
    err.append(f"merge_category_file(dry_run=False) file content: {read_entries(m_path)!r}")
# merging into a missing file just creates it from the incoming entries
m_new_path = os.path.join(tmpdir, "fresh.txt")
num_new3, new_entries3 = merge_category_file(m_new_path, ["5.5.5.5", "5.5.5.5"], dry_run=False)
if num_new3 != 1 or new_entries3 != ["5.5.5.5"] or read_entries(m_new_path) != ["5.5.5.5"]:
    err.append("merge_category_file on missing file failed")

# --- 4) load_all over the real repo botnet/ files
roster = load_all()
if sorted(roster.keys()) != sorted(BOTNET_FILES.keys()):
    err.append(f"load_all keys: {sorted(roster.keys())} != {sorted(BOTNET_FILES.keys())}")
if len(roster) != 8:
    err.append(f"load_all must cover 8 categories, got {len(roster)}")
for cat, entries in roster.items():
    if not isinstance(entries, list):
        err.append(f"load_all[{cat}] is {type(entries).__name__}, expected list")
    elif entries != sorted(set(entries), key=entries.index):
        err.append(f"load_all[{cat}] not deduped/ordered: {entries!r}")
if len(roster["zombies"]) != 1:
    err.append(f"load_all: botnet/zombies.txt should have 1 entry, got {len(roster['zombies'])}")
if is_placeholder(roster["zombies"][0]) is not True:
    err.append(f"load_all: zombies entry should be a placeholder: {roster['zombies']!r}")
if load_all(drop_placeholders=True)["zombies"] != []:
    err.append("load_all(drop_placeholders=True): zombies.txt is all placeholders -> []")
# each Settings path must be loadable without crashing (missing files -> [])
for cat, p in BOTNET_FILES.items():
    if not os.path.exists(p):
        if roster[cat] != []:
            err.append(f"load_all[{cat}]: missing file must be [], got {roster[cat]!r}")

# --- 5) write_entries roundtrip
w_path = os.path.join(tmpdir, "out.txt")
written = write_entries(w_path, ["a", "b", "c"])
if written != 3:
    err.append(f"write_entries returned {written}, expected 3")
if read_entries(w_path) != ["a", "b", "c"]:
    err.append(f"write_entries roundtrip: {read_entries(w_path)!r}")
if open(w_path, "rb").read() != b"a\nb\nc\n":
    err.append(f"write_entries format: {open(w_path, 'rb').read()!r}")

for p in [path, cat_path, m_path, m_new_path, w_path]:
    os.unlink(p)
os.rmdir(tmpdir)

print(f"read_entries/merge/write cases: 5 groups")
print(f"is_placeholder parity: {parity_ok} / {len(TABLE)} rows match core._botnet")
print(f"load_all categories: {len(roster)} -> {sorted(roster.keys())}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)