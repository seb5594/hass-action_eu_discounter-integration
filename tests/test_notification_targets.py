"""Regression tests for private Companion App routing."""
from types import SimpleNamespace as NS

from custom_components.action_eu_discounter.notification_targets import resolve_mobile_targets


def entry(user, webhook, disabled=None):
    return NS(data={"user_id": user, "webhook_id": webhook}, disabled_by=disabled)


def entity(name, disabled=None, domain="notify"):
    return NS(entity_id=name, domain=domain, disabled_by=disabled)


def test_routes_each_owned_registration_without_duplicates_or_foreign_devices():
    entries = [entry("me", "a"), entry("me", "b"), entry("other", "c"),
               entry("me", "d", "user"), entry("me", "e")]
    def entities(e):
        return [entity("notify." + e.data["webhook_id"])]
    result = resolve_mobile_targets(
        entries, "me", entities, lambda name: name != "notify.b",
        lambda hook: hook != "e", lambda hook: "notify.mobile_app_" + hook,
        lambda name: True, True,
    )
    assert result == (["notify.a"], ["mobile_app_b"])


def test_no_user_never_routes_to_any_device():
    assert resolve_mobile_targets(
        [entry("other", "a")], None, lambda e: [], lambda e: True,
        lambda h: True, lambda h: "mobile_app_a", lambda s: True, True,
    ) == ([], [])


def test_old_core_uses_only_registered_legacy_service():
    assert resolve_mobile_targets(
        [entry("me", "a"), entry("me", "b")], "me",
        lambda e: [entity("notify.a")], lambda e: True,
        lambda h: True, lambda h: "mobile_app_" + h,
        lambda s: s == "mobile_app_a", False,
    ) == ([], ["mobile_app_a"])
