"""Test configuration allowing pure domain/parser tests without Home Assistant.

When ``homeassistant`` is not installed, the integration package's ``__init__`` (which
imports Home Assistant) must not run. We register namespace package stubs that point at
the real source folders so the pure, framework-independent submodules
(``domain.*``, ``infrastructure.html_discovery``, ``infrastructure.locale_registry``)
import without side effects. Modules that require ``aiohttp``/Home Assistant are simply
not imported by the test suite.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "custom_components.action_eu_discounter"
PACKAGE_PATH = ROOT / "custom_components" / "action_eu_discounter"

if importlib.util.find_spec("homeassistant") is None:
    for name, path in (
        ("custom_components", ROOT / "custom_components"),
        (PACKAGE, PACKAGE_PATH),
    ):
        if name not in sys.modules:
            stub = types.ModuleType(name)
            stub.__path__ = [str(path)]
            sys.modules[name] = stub
