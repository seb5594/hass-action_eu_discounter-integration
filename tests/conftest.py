"""Test configuration allowing pure domain tests to run without Home Assistant installed."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if importlib.util.find_spec("homeassistant") is None:
    cc_pkg = types.ModuleType("custom_components")
    cc_pkg.__path__ = [str(ROOT / "custom_components")]
    sys.modules.setdefault("custom_components", cc_pkg)

    ad_pkg = types.ModuleType("custom_components.action_discounter")
    ad_pkg.__path__ = [str(ROOT / "custom_components" / "action_discounter")]
    sys.modules.setdefault("custom_components.action_discounter", ad_pkg)
