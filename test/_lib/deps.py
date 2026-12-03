#!/usr/bin/env python3
"""Dependency gating helpers for the UFONet test suite.

Several UFONet components depend on optional third-party packages (scapy,
pycurl, pycryptodomex).  When one of those packages is not installed the
affected test cannot run, and reporting that as a hard failure hides genuine
regressions.  These helpers let a test report SKIP (exit status 0 with an
explicit marker) instead of FAIL when a dependency is simply absent.
"""
import importlib.util
import sys


def have(module_name):
    """Return True when `module_name` can be imported without importing it."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def have_any(module_names):
    """Return True when at least one of `module_names` is importable."""
    return any(have(name) for name in module_names)


def skip(module_names, why=""):
    """Print a SKIP marker and exit successfully when a dependency is absent."""
    if isinstance(module_names, str):
        module_names = (module_names,)
    print("SKIP: %s not installed%s" % (
        ", ".join(module_names), (": " + why) if why else ""))
    sys.exit(0)


def require(module_names, why=""):
    """Skip the test unless every dependency in `module_names` is importable."""
    if isinstance(module_names, str):
        module_names = (module_names,)
    missing = [name for name in module_names if not have(name)]
    if missing:
        skip(missing, why)
