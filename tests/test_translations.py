"""Translation consistency checks.

Mirrors the `integration_checks.py` rules used by the repository owner's engine:
``translations/en.json`` must be byte-identical to ``strings.json``, and every other
translation file must carry the exact same key set as ``en.json``.
"""

from __future__ import annotations

import json
from pathlib import Path

COMPONENT = Path(__file__).resolve().parent.parent / "custom_components" / "action_eu_discounter"
STRINGS = COMPONENT / "strings.json"
EN = COMPONENT / "translations" / "en.json"
TRANSLATIONS_DIR = COMPONENT / "translations"


def _collect_keys(data: object, prefix: str = "") -> set[str]:
    """Return every dotted key path reachable in ``data``."""
    out: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            out.add(path)
            out |= _collect_keys(value, path)
    return out


def test_strings_and_english_translation_are_identical() -> None:
    assert STRINGS.read_text(encoding="utf-8") == EN.read_text(encoding="utf-8")


def test_every_translation_uses_the_english_key_set() -> None:
    english_keys = _collect_keys(json.loads(EN.read_text(encoding="utf-8")))
    others = sorted(p for p in TRANSLATIONS_DIR.glob("*.json") if p.name != "en.json")
    assert others, "expected at least one non-English translation (de.json)"
    for translation in others:
        keys = _collect_keys(json.loads(translation.read_text(encoding="utf-8")))
        missing = english_keys - keys
        extra = keys - english_keys
        assert not missing, f"{translation.name} is missing keys: {sorted(missing)}"
        assert not extra, f"{translation.name} has keys not in English: {sorted(extra)}"


def test_all_storefront_languages_are_translated():
    from custom_components.action_eu_discounter.infrastructure.locale_registry import LOCALE_REGISTRY
    for locale in LOCALE_REGISTRY.values():
        assert (TRANSLATIONS_DIR / f"{locale.language_code}.json").is_file()
