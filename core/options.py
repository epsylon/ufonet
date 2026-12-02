#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
try:
    from core import config
except ImportError:
    from . import config

class UFONetOptions:
    def __init__(self, *args):
        self.description = config.DESCRIPTION
        self.motto = config.MOTTO
        self.version = config.VERSION

    def get_options(self, user_args=None):
        return config.parse_args(user_args)
