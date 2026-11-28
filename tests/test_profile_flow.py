"""Tests covering the user-facing profile pipeline: identity, matching and digest.

Framework-independent: imports only the pure domain modules (no HA, no aiohttp).
"""

from __future__ import annotations

from custom_components.action_eu_discounter.domain.models import (
    NotificationChannel,
    ProductItem,
    UserAlertProfile,
)
from custom_components.action_eu_discounter.domain.services import (
    match_products_for_profile,
    render_match_digest,
)


def _product(
    title: str,
    *,
    code: str | None = None,
    deal: bool = False,
    new: bool = False,
) -> ProductItem:
    return ProductItem(
        title=title,
        url=f"https://www.action.com/de-de/p/{code or '0000000'}/slug/",
        article_code=code,
        is_weekly_deal=deal,
        is_new=new,
    )


def test_profile_display_name_prefers_nickname_over_person_over_id() -> None:
    assert UserAlertProfile(profile_id="p1", nickname="Alex").display_name == "Alex"
    person_profile = UserAlertProfile(profile_id="p2", person_entity_id="person.sam")
    assert person_profile.display_name == "person.sam"
    assert UserAlertProfile(profile_id="fallback").display_name == "fallback"


def test_profile_entity_slug_is_alphanumeric_only() -> None:
    assert UserAlertProfile(profile_id="Alex & Sam!").entity_slug == "Alex___Sam"
    assert UserAlertProfile(profile_id="---").entity_slug == "profile"


def test_profile_without_person_entity_still_matches() -> None:
    """A standalone nickname-only profile still receives matches - no HA entity needed."""
    profile = UserAlertProfile(
        profile_id="partner",
        nickname="Partner",
        keywords=("stich", "grinch"),
    )
    products = [
        _product("Stich Plüschtier", code="3200001", new=True),
        _product("Unrelated widget", code="3200002", new=True),
    ]
    matches = match_products_for_profile(products, profile)
    assert len(matches) == 1
    assert matches[0].profile_id == "partner"
    assert "stich" in matches[0].matched_keywords


def test_profile_empty_watch_list_returns_no_matches() -> None:
    profile = UserAlertProfile(profile_id="idle")  # no keywords, no categories
    assert match_products_for_profile([_product("Anything", new=True)], profile) == []


def test_render_match_digest_lists_matches_with_country() -> None:
    profile = UserAlertProfile(profile_id="partner", nickname="Partner")
    matches = match_products_for_profile(
        [_product("Stich Plüschtier", code="3200001", new=True)],
        UserAlertProfile(profile_id="partner", nickname="Partner", keywords=("stich",)),
    )
    title, message = render_match_digest(profile, matches, locale_country_name="Germany")
    assert "Partner" in title
    assert "Germany" in title
    assert "Stich" in message
    assert "3200001" in message


def test_render_match_digest_without_matches_uses_plain_fallback() -> None:
    profile = UserAlertProfile(profile_id="partner", nickname="Partner")
    title, message = render_match_digest(profile, [], locale_country_name="Germany")
    assert "No new" in title
    assert "Nothing matched" in message


def test_render_match_digest_truncates_long_lists() -> None:
    profile = UserAlertProfile(profile_id="x", nickname="x")
    products = [_product(f"Item {i}", code=f"30000{i:02d}", deal=True) for i in range(15)]
    matches = match_products_for_profile(
        products,
        UserAlertProfile(profile_id="x", nickname="x", keywords=("item",)),
    )
    _title, message = render_match_digest(profile, matches)
    assert "and 5 more" in message


def test_notification_channel_default_data_template_is_empty_dict() -> None:
    channel = NotificationChannel(service="notify.mobile_app_alex")
    assert channel.data_template == {}
    assert channel.service == "notify.mobile_app_alex"
