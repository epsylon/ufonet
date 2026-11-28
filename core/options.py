#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import argparse

try:
    from core import config
except ImportError: # imported as part of another package root
    from . import config

# botnet/data source paths [kept for backwards compatibility]
BOTNET_FILES = (
    "zombies_file", "aliens_file", "droids_file", "ucavs_file", "rpcs_file",
    "dnss_file", "ntps_file", "snmps_file", "dorks_file", "nodes_file",
    "globalnet_file",
)

# botnet counters/strings computed while building the parser
BOTNET_COUNTS = (
    "sengines", "zombies", "aliens", "droids", "ucavs", "rpcs", "dnss", "ntps",
    "snmps", "dorks", "nodes", "globalnet", "tools", "etools", "weapons",
    "ebotnet", "eweapons", "total_botnet", "d_energy", "y_energy", "x_energy",
    "formula",
)

class UFONetOptions(argparse.ArgumentParser):
    """Thin compatibility wrapper: the CLI lives in core/config.py.

    Everything (arguments, banner, botnet counters) is delegated to
    core.config, but the class stays a real argparse.ArgumentParser so any
    existing caller keeps working unchanged.
    """
    def __init__(self, *args, **kwargs):
        proto = config.build_parser() # retrieve parser definition + botnet counts
        # set botnet counters before argparse init (kept from the original flow)
        for attr in BOTNET_FILES + BOTNET_COUNTS:
            setattr(self, attr, getattr(proto, attr))
        argparse.ArgumentParser.__init__(self, prog=proto.prog, description=proto.description)
        self.motto = proto.motto
        self.version = proto.version
        self._replay_arguments(proto) # copy every argument/group (same order)

    def _replay_arguments(self, proto):
        """Copy the whole argument definition from the reference parser."""
        targets = {id(proto._positionals): self._positionals, id(proto._optionals): self._optionals}
        for group in proto._action_groups:
            target = targets.get(id(group))
            if target is None:
                target = self.add_argument_group(group.title, group.description)
                targets[id(group)] = target
            for action in group._group_actions:
                if action.dest == 'help': # already created by argparse init
                    continue
                target._add_action(action)

    # --- botnet counters (delegating to core.config) -----------------------
    def extract_sengines(self):
        return config.extract_sengines()

    def extract_tools(self):
        return config.extract_tools()

    def extra_tools(self):
        return config.extra_tools()

    def extract_weapons(self):
        return config.extract_weapons()

    def extra_weapons(self):
        return config.extra_weapons()

    def electronic_botnet(self):
        return config.electronic_botnet(self.zombies, self.aliens, self.droids, self.ucavs, self.rpcs, self.dnss, self.ntps, self.snmps)

    def extract_zombies(self):
        return config.count_lines(self.zombies_file)

    def extract_aliens(self):
        return config.count_lines(self.aliens_file)

    def extract_droids(self):
        return config.count_lines(self.droids_file)

    def extract_ucavs(self):
        return config.count_lines(self.ucavs_file)

    def extract_rpcs(self):
        return config.count_lines(self.rpcs_file)

    def extract_dnss(self):
        return config.count_lines(self.dnss_file)

    def extract_ntps(self):
        return config.count_lines(self.ntps_file)

    def extract_snmps(self):
        return config.count_lines(self.snmps_file)

    def extract_dorks(self):
        return config.count_lines(self.dorks_file)

    def extract_nodes(self):
        return config.count_lines(self.nodes_file)

    def extract_globalnet(self):
        return config.count_lines(self.globalnet_file)

    def extract_d_energy(self):
        return config.extract_d_energy()

    def extract_y_energy(self):
        return config.extract_y_energy(self.total_botnet, self.dorks, self.sengines, self.tools, self.weapons, self.nodes, self.globalnet)

    def extract_x_energy(self):
        return config.extract_x_energy(self.y_energy, self.d_energy)

    def formula_x_energy(self):
        return config.formula_x_energy(self.y_energy)

    def get_options(self, user_args=None):
        return config.parse_args(user_args)