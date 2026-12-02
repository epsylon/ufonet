#!/usr/bin/env python3
"""Self-update mechanism: the CLI '--update' option drives update.py (git pull from the GitHub mirror)."""
import sys, subprocess

err = []

with open("core/config.py", encoding="utf-8") as f:
    cfg = f.read()
has_update_opt = '"--update"' in cfg
if not has_update_opt:
    err.append("--update option not registered in config.py")

with open("core/update.py", encoding="utf-8") as f:
    upd = f.read()
has_git_pull = "git pull" in upd
has_mirror = "github.com/epsylon/ufonet" in upd
if not has_git_pull:
    err.append("update.py doesn't invoke 'git pull'")
if not has_mirror:
    err.append("update.py missing GitHub mirror URL")

r = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True)
inside_git = (r.returncode == 0 and "true" in r.stdout)  # informational: a release tarball is not a git checkout

print("--update option:    OK=%s" % has_update_opt)
print("update.py git pull: OK=%s" % has_git_pull)
print("GitHub mirror URL:  OK=%s" % has_mirror)
print("inside git workdir: %s (informational)" % inside_git)

for e in err:
    print("FAIL:", e)

sys.exit(0 if not err else 1)
