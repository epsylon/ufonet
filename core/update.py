#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import os
from subprocess import PIPE
from subprocess import Popen as execute
        
class Updater(object):
    """     
    Update UFONet automatically from a .git repository
    """     
    def __init__(self):
        GIT_REPOSITORY = "https://code.03c8.net/epsylon/ufonet"
        GIT_REPOSITORY2 = "https://github.com/epsylon/ufonet"
        if not os.path.exists(".git"):
            print("Not any .git repository found!\n")
            print("="*30)
            print("\nTo have working this feature, you should clone UFONet with:\n")
            print("$ git clone %s" % GIT_REPOSITORY)
            print("\nAlso you can try this other mirror:\n")
            print("$ git clone %s" % GIT_REPOSITORY2 + "\n")
        else:
            # L5: argv lists (no shell=True), and the stash POP is checked: on a
            # conflict the edits used to stay stranded in the stash while the
            # tool still printed the success line.
            def _git(args):
                return execute(["git"] + args, shell=False, stdout=PIPE, stderr=PIPE).communicate()[0]
            stash = _git(["stash", "push", "-m", "ufonet user modifications"])
            pull = _git(["pull"])
            pop_rc = execute(["git", "stash", "pop"], shell=False, stdout=PIPE, stderr=PIPE)
            pop_stash = pop_rc.communicate()[0]
            combined = (stash + pull + pop_stash).decode('utf-8')
            print("[Info] [GitHub] Reply:\n\n"+combined)
            if pop_rc.returncode != 0 or "conflict" in combined.lower():
                print("[Error] [AI] The stash could NOT be re-applied cleanly.")
                print("[Error] [AI] Your modifications are still in the stash -- recover them with:")
                print("  git stash list ; git stash pop\n")
                return
            already_updated = b"Already up-to-date" in pull or b"Already up to date" in pull
            if not already_updated:
                print("[Info] [AI] Congratulations!! UFONet has been updated... ;-)\n")
            else:
                print("[Info] [AI] Your UFONet doesn't need to be updated... ;-)\n")
