"""Notification action templates must be rendered inside nested action data."""

from __future__ import annotations

import pytest

pytest.importorskip("homeassistant")

import asyncio
from types import SimpleNamespace

from custom_components.action_eu_discounter import services
from custom_components.action_eu_discounter.domain.models import MatchDigest


def test_custom_action_renders_title_message_and_nested_markdown(monkeypatch):
    calls = {}

    class FakeTemplate:
        def __init__(self, value, _hass):
            self.value = value

        def async_render(self, variables):
            rendered = self.value
            for name, value in variables.items():
                rendered = rendered.replace("{{ " + name + " }}", str(value))
            return rendered

    class FakeScript:
        def __init__(self, _hass, actions, *_args):
            calls["actions"] = actions

        async def async_run(self, *, run_variables, context=None):
            calls["variables"] = run_variables
            calls["context"] = context

    monkeypatch.setattr(services, "Template", FakeTemplate)
    monkeypatch.setattr(services, "Script", FakeScript)
    profile = SimpleNamespace(
        notification_actions=(
            {
                "action": "notify.all_in_one",
                "data": {
                    "title": "*{{ title }}*",
                    "message": "{{ message }}",
                    "data": {"preview": "{{ markdown }}"},
                },
            },
        ),
        person_entity_id=None,
    )
    digest = MatchDigest(
        title="New Action alert",
        message="A product matched",
        markdown="[Example](https://www.action.com/de-de/p/1/example/)",
        matches=(),
    )

    asyncio.run(services.async_dispatch_product_alert(object(), profile, digest))

    assert calls["actions"][0]["data"] == {
        "title": "*New Action alert*",
        "message": "A product matched",
        "data": {"preview": digest.markdown},
    }
    assert calls["variables"]["title"] == digest.title
    assert calls["variables"]["message"] == digest.message
