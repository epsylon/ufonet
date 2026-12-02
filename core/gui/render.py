#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import os

GUI_DIR = os.path.dirname(os.path.abspath(__file__))

def load(relpath):
    # read a template/asset from core/gui/
    with open(os.path.join(GUI_DIR, relpath), encoding='utf-8') as f:
        return f.read()

def render(template, **tokens):
    # fill {{TOKEN}} placeholders in a template with real data
    html = load(template)
    for key, value in tokens.items():
        html = html.replace('{{' + key + '}}', str(value))
    return html
